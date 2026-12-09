fn touched() -> bool {
    println!("rhs");
    true
}

fn main() {
    println!("{}", false && touched());
    println!("{}", true || touched());
    println!("{}", true && touched());
    println!("{}", !false);
    let a = -7i32;
    let b = 3i32;
    println!("{}", a / b);
    println!("{}", a % b);
    println!("{}", -a / -b);
    println!("{}", -a % -b);
    println!("{}", -2147483648i32);
    println!("{}", 2147483647i32);
    println!("{}", -9223372036854775808i64);
    println!("{}", 9223372036854775807i64);
    println!("한글 {{ok}}\t\"\n끝\\");
    println!("");
}
