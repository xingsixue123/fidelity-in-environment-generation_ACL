// Reference model: settable hexadecimal counter. An internal counter (cnt) counts / loads set_num;
// the outputs number/zero are registered copies of it one edge later (clarification: number lags the
// internal count by exactly one cycle, zero is derived from the value number receives).
// Async active-low reset clears everything (number = zero = 0 at once; zero rises at the first edge after release).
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
