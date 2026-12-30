`default_nettype wire
module RefModule (
    input            clk,
    input            rst_n,
    output reg [3:0] gray_out
);
    reg        tick;   // toggles every clock; the count advances when it is 1
    wire [3:0] bin  = {gray_out[3], gray_out[3]^gray_out[2], gray_out[3]^gray_out[2]^gray_out[1],
                       gray_out[3]^gray_out[2]^gray_out[1]^gray_out[0]};
    wire [3:0] binp = bin + 4'd1;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            gray_out <= 4'd0;
            tick     <= 1'b0;
        end else begin
            tick <= ~tick;
            if (tick) gray_out <= binp ^ (binp >> 1);
        end
    end
endmodule
