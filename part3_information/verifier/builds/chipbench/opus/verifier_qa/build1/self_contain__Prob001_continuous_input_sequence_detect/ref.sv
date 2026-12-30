// Reference: 8-bit shift register a_tem (new bit into LSB); match is registered from the value
// a_tem held before the edge (1 cycle after a_tem shows 0111_0001). Async active-low reset.
module RefModule (
    input      clk,
    input      rst_n,
    input      a,
    output reg match
);
    reg [7:0] a_tem;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) a_tem <= 8'b0;
        else        a_tem <= {a_tem[6:0], a};
    end
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) match <= 1'b0;
        else        match <= (a_tem == 8'b0111_0001);
    end
endmodule
