`timescale 1 ps/1 ps
// Reference: decimal up/down counter (0..9 wrapping), zero <= (number == 0) registered from the
// present number (high in the cycle after number was 0). Asynchronous active-low reset.
module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       mode,
    output reg  [3:0] number,
    output reg        zero
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            number <= 4'd0; zero <= 1'b0;
        end else begin
            zero <= (number == 4'd0);
            if (mode) number <= (number >= 4'd9) ? 4'd0 : number + 4'd1;
            else      number <= (number == 4'd0) ? 4'd9 : number - 4'd1;
        end
    end
endmodule
