module RefModule (
    input            clk,
    input            rst_n,
    input            set,
    input      [3:0] set_num,
    output reg       zero,
    output reg [3:0] number
);
    // internal counter (increment / set / reset); number and zero are registered
    // from it one cycle later, so number lags the internal count by exactly one cycle.
    reg [3:0] Ref_cnt;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            Ref_cnt <= 4'd0;
            number  <= 4'd0;
            zero    <= 1'b0;
        end else begin
            if (set) Ref_cnt <= set_num;
            else     Ref_cnt <= Ref_cnt + 4'd1;
            number <= Ref_cnt;
            zero   <= (Ref_cnt == 4'd0);
        end
    end
endmodule
