fn condition(value: i32) -> bool {
    println!("{}", value);
    value < 4
}

fn trace(value: i32) -> bool {
    println!("{}", value);
    value > 0
}

fn sign(value: i32) -> i32 {
    if value < 0 {
        return -1;
    } else if value == 0 {
        return 0;
    }
    1
}

fn main() {
    let mut outer = 0;
    let mut total = 0;
    while condition(outer) {
        outer += 1;
        let mut inner = 0;
        while inner < 4 {
            inner += 1;
            if inner == 1 {
                continue;
            }
            if inner == 3 {
                break;
            }
            let outer = outer + inner;
            total += outer;
        }
        if outer == 3 {
            break;
        }
        {
            let outer = 2;
            total += outer;
        }
    }
    println!("{}", total);
    println!("{}", false && trace(-10));
    println!("{}", true || trace(-20));
    println!("{}", !false && trace(30));
    println!("{}", false || trace(40));
    println!("{}", sign(-2));
    println!("{}", sign(0));
    println!("{}", sign(2));
}
