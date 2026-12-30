// 001011 sequence generator: 6-bit register (reset value 001011) rotates left every clock,
// data is a registered copy of its MSB (lags the rotation by one clock).
module RefModule (
    input  clk,
    input  rst_n,
    output reg data
);
    reg [5:0] sreg;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sreg <= 6'b001011;
            data <= 1'b0;
        end else begin
            sreg <= {sreg[4:0], sreg[5]};
            data <= sreg[5];
        end
    end
endmodule
