// Reference: hexadecimal settable counter with a one-cycle output lag.
// Internal counter cnt: reset 0, set ? set_num : cnt+1.  number/zero are registered copies of cnt
// (number <= cnt, zero <= (cnt == 0)), so they lag the internal count by one clock.
module RefModule (
    input            clk,
    input            rst_n,
    input            set,
    input      [3:0] set_num,
    output reg       zero,
    output reg [3:0] number
);
    reg [3:0] cnt;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt    <= 4'd0;
            number <= 4'd0;
            zero   <= 1'b0;
        end else begin
            if (set) cnt <= set_num;
            else     cnt <= cnt + 4'd1;
            number <= cnt;
            zero   <= (cnt == 4'd0);
        end
    end
endmodule
