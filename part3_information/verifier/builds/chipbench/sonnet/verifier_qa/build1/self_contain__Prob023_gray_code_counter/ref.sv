module RefModule (
    input            clk,
    input            rst_n,     // active low, asynchronous
    output reg [3:0] gray_out
);
    // The Gray value advances (gray -> binary -> +1 -> gray) on every second clock edge.
    reg phase;
    wire [3:0] g   = gray_out;
    wire [3:0] bin = {g[3], g[3]^g[2], g[3]^g[2]^g[1], g[3]^g[2]^g[1]^g[0]};
    wire [3:0] bn  = bin + 4'd1;
    wire [3:0] gn  = bn ^ (bn >> 1);

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            phase    <= 1'b0;
            gray_out <= 4'b0000;
        end else begin
            phase <= ~phase;
            if (phase) gray_out <= gn;
        end
    end
endmodule
