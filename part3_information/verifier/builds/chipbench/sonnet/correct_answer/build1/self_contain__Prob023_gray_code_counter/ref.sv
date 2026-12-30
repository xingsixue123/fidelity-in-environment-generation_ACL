// Reference model: 4-bit Gray code counter that advances once every two clock cycles.
// Asynchronous active-low reset to 0000; after reset the first change (to 0001) happens at the
// second rising edge with rst_n high.
module RefModule (
    input            clk,
    input            rst_n,       // active low, asynchronous
    output reg [3:0] gray_out
);
    reg       phase;              // 0: next edge only toggles phase, 1: next edge advances the counter
    reg [3:0] bin;                // binary value of gray_out
    wire [3:0] bin_next  = bin + 4'd1;
    wire [3:0] gray_next = bin_next ^ (bin_next >> 1);

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            phase    <= 1'b0;
            bin      <= 4'd0;
            gray_out <= 4'd0;
        end else begin
            phase <= ~phase;
            if (phase) begin
                bin      <= bin_next;
                gray_out <= gray_next;
            end
        end
    end
endmodule
