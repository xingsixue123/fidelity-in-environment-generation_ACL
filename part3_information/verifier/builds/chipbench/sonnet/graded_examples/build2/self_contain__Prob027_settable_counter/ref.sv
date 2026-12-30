// Reference: hexadecimal settable counter with output stage.
// Internal counter num: reset 0, set ? set_num : num+1 (wraps 15->0).
// number <= num, zero <= (num==0) one cycle later (number lags num by one cycle; zero == (number==0) except in reset).
// Async active-low reset clears num, number, zero immediately.
module RefModule (
    input        clk,
    input        rst_n,
    input        set,
    input  [3:0] set_num,
    output reg       zero,
    output reg [3:0] number
);
    reg [3:0] num;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            num    <= 4'd0;
            number <= 4'd0;
            zero   <= 1'b0;
        end else begin
            num    <= set ? set_num : num + 4'd1;
            number <= num;
            zero   <= (num == 4'd0);
        end
    end
endmodule
