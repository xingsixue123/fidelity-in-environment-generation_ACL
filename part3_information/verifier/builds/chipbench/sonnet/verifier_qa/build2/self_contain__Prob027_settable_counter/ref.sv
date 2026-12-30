module RefModule (
    input clk,
    input rst_n,
    input set,
    input [3:0] set_num,
    output reg zero,
    output reg [3:0] number
);
    // internal counter: increments, or loads set_num while set is high; wraps F -> 0
    reg [3:0] cnt;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt    <= 4'd0;
            number <= 4'd0;
            zero   <= 1'b0;
        end else begin
            if (set) cnt <= set_num;
            else     cnt <= cnt + 4'd1;
            // outputs are a registered copy of the internal counter (one extra cycle of lag)
            number <= cnt;
            zero   <= (cnt == 4'd0);
        end
    end
endmodule
