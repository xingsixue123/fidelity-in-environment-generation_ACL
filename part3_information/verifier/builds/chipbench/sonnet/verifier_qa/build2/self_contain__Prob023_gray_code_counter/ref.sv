module RefModule (
    input clk,
    input rst_n,
    output reg [3:0] gray_out
);
    // 4-bit Gray counter that advances one Gray step every second clock edge.
    reg phase;                       // 0: skip edge, 1: advance edge
    wire [3:0] bin  = {gray_out[3],
                       gray_out[3] ^ gray_out[2],
                       gray_out[3] ^ gray_out[2] ^ gray_out[1],
                       gray_out[3] ^ gray_out[2] ^ gray_out[1] ^ gray_out[0]};
    wire [3:0] nbin = bin + 4'd1;
    wire [3:0] ngray = nbin ^ (nbin >> 1);

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            phase    <= 1'b0;
            gray_out <= 4'b0000;
        end else begin
            phase <= ~phase;
            if (phase) gray_out <= ngray;
        end
    end
endmodule
