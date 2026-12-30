// Reference model: 8-bit shift register, registered match one cycle after the register holds 8'b0111_0001
module RefModule (
    input  clk,
    input  rst_n,
    input  a,
    output reg match
);
    localparam [7:0] PATTERN = 8'b0111_0001;

    reg [7:0] a_tem;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            a_tem <= 8'b0;
            match <= 1'b0;
        end else begin
            a_tem <= {a_tem[6:0], a};
            // compares the value a_tem held before this edge -> one extra cycle of latency
            match <= (a_tem == PATTERN);
        end
    end
endmodule
