// Reference model: internal hex counter (set -> set_num, else +1); number and zero are registered
// copies taken from the internal value of the previous edge (zero = internal == 0).
// Async active-low reset: counter, number and zero are 0.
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
            cnt <= 4'd0; number <= 4'd0; zero <= 1'b0;
        end else begin
            cnt    <= set ? set_num : cnt + 4'd1;
            number <= cnt;
            zero   <= (cnt == 4'd0);
        end
    end
endmodule
