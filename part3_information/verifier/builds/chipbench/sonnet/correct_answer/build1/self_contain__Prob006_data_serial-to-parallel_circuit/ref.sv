module RefModule (
    input            clk,
    input            rst_n,
    input            valid_a,
    input            data_a,
    output reg       ready_a,
    output reg       valid_b,
    output reg [5:0] data_b
);
    reg [5:0] rx;      // bits received so far in the current word (bit i = i-th received bit)
    reg [2:0] cnt;     // number of bits received in the current word

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ready_a <= 1'b0;
            valid_b <= 1'b0;
            data_b  <= 6'd0;
            rx      <= 6'd0;
            cnt     <= 3'd0;
        end else begin
            ready_a <= 1'b1;            // rises at the first edge after reset release, then stays high
            valid_b <= 1'b0;            // one-cycle pulse
            if (valid_a && ready_a) begin
                if (cnt == 3'd5) begin  // sixth bit: first bit -> bit 0, last bit -> bit 5
                    data_b  <= {data_a, rx[4:0]};
                    valid_b <= 1'b1;
                    cnt     <= 3'd0;
                end else begin
                    rx[cnt[2:0]] <= data_a;
                    cnt          <= cnt + 3'd1;
                end
            end
        end
    end
endmodule
