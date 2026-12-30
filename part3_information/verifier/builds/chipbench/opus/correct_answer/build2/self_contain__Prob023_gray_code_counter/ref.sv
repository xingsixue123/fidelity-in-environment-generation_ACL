module RefModule (
    input            clk,
    input            rst_n,    // active-low asynchronous reset
    output reg [3:0] gray_out
);
    reg       phase;           // the counter advances on every second rising edge
    wire [3:0] bin  = {gray_out[3],
                       gray_out[3] ^ gray_out[2],
                       gray_out[3] ^ gray_out[2] ^ gray_out[1],
                       gray_out[3] ^ gray_out[2] ^ gray_out[1] ^ gray_out[0]};   // Gray -> binary
    wire [3:0] binp = bin + 4'd1;                                                  // increment
    wire [3:0] nxt  = binp ^ {1'b0, binp[3:1]};                                    // binary -> Gray

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            phase    <= 1'b0;
            gray_out <= 4'b0000;
        end else begin
            phase <= ~phase;
            if (phase) gray_out <= nxt;
        end
    end
endmodule
