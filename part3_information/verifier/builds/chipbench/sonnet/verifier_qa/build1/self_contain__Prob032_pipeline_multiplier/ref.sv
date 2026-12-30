module RefModule (
    input            clk,
    input            rst_n,
    input      [3:0] mul_a,
    input      [3:0] mul_b,
    output reg [7:0] mul_out
);
    // two register stages: stage 1 = sum of partial products, stage 2 = mul_out
    reg [7:0] Ref_s1_lo, Ref_s1_hi;   // two partial sums (bits 0-1 and bits 2-3 of mul_b)

    wire [7:0] pp0 = mul_b[0] ? {4'b0, mul_a}       : 8'd0;
    wire [7:0] pp1 = mul_b[1] ? {3'b0, mul_a, 1'b0} : 8'd0;
    wire [7:0] pp2 = mul_b[2] ? {2'b0, mul_a, 2'b0} : 8'd0;
    wire [7:0] pp3 = mul_b[3] ? {1'b0, mul_a, 3'b0} : 8'd0;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            Ref_s1_lo <= 8'd0;
            Ref_s1_hi <= 8'd0;
            mul_out   <= 8'd0;
        end else begin
            Ref_s1_lo <= pp0 + pp1;
            Ref_s1_hi <= pp2 + pp3;
            mul_out   <= Ref_s1_lo + Ref_s1_hi;
        end
    end
endmodule
