fn main() {
    println!("{}", sum(100));
}

/* Sum the integers from 1 through the limit.
   /* Nested comments are skipped too. */
*/
pub fn sum(limit: i64) -> i64 {
    let mut total = 0;
    let mut number = 1;
    while number <= limit {
        total += number;
        number += 1;
    }
    total
}
