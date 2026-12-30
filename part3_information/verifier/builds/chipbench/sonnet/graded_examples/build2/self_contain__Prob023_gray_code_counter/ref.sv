// Reference: Gray code -> binary -> +1 -> Gray pipeline built from three registers with async active-low reset
// (follows the 5-step process in the prompt). The binary value advances only every second cycle, so after reset
// gray_out is 0000 at the 1st edge, 0001 at the 2nd edge, 0001 at the 3rd, 0011 at the 4th, ... (each code held 2 cycles).
module RefModule (
    input  clk,
    input  rst_n,
    output reg [3:0] gray_out
);
    reg  [3:0] bin_out;
    reg  [3:0] bin_add;
    wire [3:0] gray_wire = (bin_add >> 1) ^ bin_add;          // binary -> gray
    wire [3:0] bin_from_gray = {gray_wire[3],
                                gray_wire[3] ^ gray_wire[2],
                                gray_wire[3] ^ gray_wire[2] ^ gray_wire[1],
                                gray_wire[3] ^ gray_wire[2] ^ gray_wire[1] ^ gray_wire[0]};  // gray -> binary
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            bin_out  <= 4'b0;
            bin_add  <= 4'b0;
            gray_out <= 4'b0;
        end else begin
            bin_out  <= bin_from_gray;
            bin_add  <= bin_out + 4'd1;
            gray_out <= gray_wire;
        end
    end
endmodule
