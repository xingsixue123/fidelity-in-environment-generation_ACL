module TopModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [3:0] mul_a,
    input  wire [3:0] mul_b,
    output reg  [7:0] mul_out
);
    // Stage 1: registered partial products
    reg [7:0] pp0, pp1, pp2, pp3;

    // Stage 2: final sum registered into mul_out (2-cycle latency)
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            pp0     <= 8'd0;
            pp1     <= 8'd0;
            pp2     <= 8'd0;
            pp3     <= 8'd0;
            mul_out <= 8'd0;
        end else begin
            pp0     <= mul_b[0] ? {4'b0000, mul_a}         : 8'd0;
            pp1     <= mul_b[1] ? {3'b000,  mul_a, 1'b0}   : 8'd0;
            pp2     <= mul_b[2] ? {2'b00,   mul_a, 2'b00}  : 8'd0;
            pp3     <= mul_b[3] ? {1'b0,    mul_a, 3'b000} : 8'd0;
            mul_out <= pp0 + pp1 + pp2 + pp3;
        end
    end
endmodule
