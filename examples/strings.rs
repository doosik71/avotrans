fn main() {
    // Comment delimiters inside strings are printed literally.
    println!("한글 {{값}}\t\"인용\"\n끝\\");
    println!(r#"raw "quote", {{ok}}, \n, /* text */"#);
    println!("코드 \u{1F642} \x41 \'");
    println!("이어\
        쓰기");
    println!("");

    let 한 = 1;
    let 한 = 한 + 1;
    println!("{}", 한);
}
