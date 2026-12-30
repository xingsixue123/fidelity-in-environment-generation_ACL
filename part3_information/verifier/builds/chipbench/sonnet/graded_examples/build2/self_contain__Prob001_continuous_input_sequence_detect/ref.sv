// Reference: 8-bit shift register a_tem (asynchronous active-low reset to 0); match is a registered
// output that compares the value a_tem held BEFORE the current edge against 8'b0111_0001
// (1 extra cycle of latency after the shift register matches).
module RefModule (
    input  clk,
    input  rst_n,
    input  a,
    output reg match
);
    reg [7:0] a_tem;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            a_tem <= 8'b0;
            match <= 1'b0;
        end else begin
            a_tem <= {a_tem[6:0], a};
            match <= (a_tem == 8'b0111_0001);
        end
    end
endmodule
