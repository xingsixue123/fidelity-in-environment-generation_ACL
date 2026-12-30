module RefModule(
    input  wire       clk,
    input  wire       rst_n,
    input  wire [3:0] mul_a,
    input  wire [3:0] mul_b,
    output reg  [7:0] mul_out
);
    reg [3:0] a1, b1;
    reg [7:0] p1;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            a1 <= 4'd0; b1 <= 4'd0; p1 <= 8'd0; mul_out <= 8'd0;
        end else begin
            a1 <= mul_a;
            b1 <= mul_b;
            p1 <= a1 * b1;
            mul_out <= p1;
        end
    end
endmodule
