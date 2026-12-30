`timescale 1 ps/1 ps
// Reference: internal 4-bit counter cnt (async reset 0; set -> set_num, else +1, wraps);
// number <= cnt and zero <= (cnt == 0) are registered one cycle later.
// Asynchronous active-low reset: number = zero = 0 immediately.
module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       set,
    input  wire [3:0] set_num,
    output reg        zero,
    output reg  [3:0] number
);
    reg [3:0] cnt;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt <= 4'd0; number <= 4'd0; zero <= 1'b0;
        end else begin
            cnt    <= set ? set_num : cnt + 4'd1;
            number <= cnt;
            zero   <= (cnt == 4'd0);
        end
    end
endmodule
