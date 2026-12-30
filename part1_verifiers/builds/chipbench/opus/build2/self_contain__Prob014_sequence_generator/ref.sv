`timescale 1 ps/1 ps
// Reference: 6-bit register initialized to 001011 rotating left each clock; data is a register
// loaded with bit 5 of the rotating register (data = 0 during reset; after release the output
// stream is 0,0,1,0,1,1,0,0,1,...). Async active-low reset.
module RefModule (
    input  wire clk,
    input  wire rst_n,
    output reg  data
);
    reg [5:0] seq;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            seq  <= 6'b001011;
            data <= 1'b0;
        end else begin
            seq  <= {seq[4:0], seq[5]};
            data <= seq[5];
        end
    end
endmodule
