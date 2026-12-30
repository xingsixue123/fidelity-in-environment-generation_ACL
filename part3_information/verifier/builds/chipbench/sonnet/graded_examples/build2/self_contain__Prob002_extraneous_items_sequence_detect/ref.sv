// Reference: 9-bit shift register a_tem (async active-low reset). The front-half check (a_tem[8:6]==011) and the
// back-half check (a_tem[2:0]==110) are each registered once, then ANDed: match goes high on the 2nd rising edge
// after the pattern's last bit was applied to a (1st edge captures it, 2nd edge registers the checks).
module RefModule (
    input  clk,
    input  rst_n,
    input  a,
    output match
);
    reg [8:0] a_tem;
    reg match_f, match_b;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            a_tem   <= 9'b0;
            match_f <= 1'b0;
            match_b <= 1'b0;
        end else begin
            a_tem   <= {a_tem[7:0], a};
            match_f <= (a_tem[8:6] == 3'b011);
            match_b <= (a_tem[2:0] == 3'b110);
        end
    end
    assign match = match_f & match_b;
endmodule
