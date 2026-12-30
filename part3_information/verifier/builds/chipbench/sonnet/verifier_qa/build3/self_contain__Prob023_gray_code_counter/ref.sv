module RefModule (
    input            clk,
    input            rst_n,
    output reg [3:0] gray_out
);
    // Counter that advances once every two clock cycles: after reset release gray_out first becomes 0001 on the
    // second rising edge, 0011 on the fourth, ... (16-value Gray sequence, then wraps to 0000).
    reg       phase;                       // 0: first cycle of a pair, 1: second cycle (advance)
    reg [3:0] gray_in;                     // current Gray value (internal)
    wire [3:0] bin_cur  = {gray_in[3], gray_in[3]^gray_in[2], gray_in[3]^gray_in[2]^gray_in[1],
                           gray_in[3]^gray_in[2]^gray_in[1]^gray_in[0]};   // Gray -> binary
    wire [3:0] bin_next = bin_cur + 4'd1;                                    // +1
    wire [3:0] gray_nxt = bin_next ^ (bin_next >> 1);                        // binary -> Gray

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            phase    <= 1'b0;
            gray_in  <= 4'b0000;
            gray_out <= 4'b0000;
        end else begin
            phase <= ~phase;
            if (phase) begin
                gray_in  <= gray_nxt;
                gray_out <= gray_nxt;
            end
        end
    end
endmodule
