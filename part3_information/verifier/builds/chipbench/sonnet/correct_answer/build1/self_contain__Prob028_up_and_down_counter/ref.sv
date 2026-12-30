// Reference model: decimal (0..9) up/down counter with a registered "zero" flag.
//   mode=1: number counts up 0,1,...,9,0,...   mode=0: number counts down 9,...,0,9,...
//   zero is registered from the PRESENT value of number: zero <= (number == 0), i.e. it is high in the
//   cycle after number was 0.
// Asynchronous active-low reset: number = 0, zero = 0.
module RefModule (
    input            clk,
    input            rst_n,        // active low, asynchronous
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
            if (mode) begin
                if (number == 4'd9) number <= 4'd0;
                else                number <= number + 4'd1;
            end else begin
                if (number == 4'd0) number <= 4'd9;
                else                number <= number - 4'd1;
            end
        end
    end
endmodule
