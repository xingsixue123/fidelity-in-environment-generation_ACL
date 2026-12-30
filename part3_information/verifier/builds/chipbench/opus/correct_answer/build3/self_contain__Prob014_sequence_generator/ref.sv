// Reference model: 001011 sequence generator. A 6-bit register initialised (by reset) to 001011 rotates
// left on every rising edge; data is a register loaded with bit 5 of the rotating register, so the
// first edge after reset outputs 0, then 0, 1, 0, 1, 1, 0, 0, ... Asynchronous active-low reset: data = 0.
module RefModule (
    input  wire clk,
    input  wire rst_n,
    output reg  data
);
    reg [5:0] sr;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sr <= 6'b001011; data <= 1'b0;
        end else begin
            sr   <= {sr[4:0], sr[5]};
            data <= sr[5];
        end
    end
endmodule
