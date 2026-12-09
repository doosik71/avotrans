fn increment(mut value: i64, limit: i64) -> i64 {
    value += 1;
    if value > limit {
        return limit;
    }
    value
}

fn main() {
    let min32 = -(0x8000_0000i32);
    let max32: i32 = 2_147_483_647;
    let min64: i64 = -9_223_372_036_854_775_808;
    let max64 = 0x7fff_ffff_ffff_ffff_i64;

    println!("{}", min32);
    println!("{}", max32);
    println!("{}", min64);
    println!("{}", max64);

    let negative = -7;
    let positive = 3;
    println!("{}", negative / positive);
    println!("{}", negative % positive);
    println!("{}", -negative / -positive);
    println!("{}", -negative % -positive);

    let mut inferred = 0;
    let mixed = inferred + 2;
    inferred = increment(0o7_i64, 8);
    println!("{}", mixed + inferred * 0b11);
    println!("{}", (mixed + inferred) * 0b11);
    println!("{}", inferred >= 8 && inferred != 9);
}
