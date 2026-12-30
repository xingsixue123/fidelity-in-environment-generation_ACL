// Reference model: decimal (0..9) up/down counter. mode=1 counts up (9 -> 0), mode=0 counts down (0 -> 9).
// zero is a registered flag derived from the PRESENT value of number: it is 1 in the cycle after number was 0.
// Async active-low reset: number = 0, zero = 0.
module RefModule (
    input            clk,
    input            rst_n,
    input            mode,
    output reg [3:0] number,
    output reg       zero
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            number <= 4'd0;
            zero   <= 1'b0;
        end else begin
            zero <= (number == 4'd0);
            if (mode) number <= (number == 4'd9) ? 4'd0 : number + 4'd1;
            else      number <= (number == 4'd0) ? 4'd9 : number - 4'd1;
        end
    end
endmodule
