// Reference model: 8-bit shift register a_tem (async active-low reset) and a REGISTERED match flag that
// compares the value a_tem held before the current clock edge with 8'b0111_0001 (match lags a_tem by one cycle).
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
