module RefModule (
    input            clk,
    input            rst_n,
    output reg [3:0] gray_out
);
    // gray -> binary -> +1 -> gray loop through two pipeline registers: the
    // counter advances every two clock cycles; after reset gray_out is 0000 and
    // becomes 0001 at the second rising edge with rst_n high.
    reg  [3:0] bin_out;
    reg  [3:0] bin_add;
    wire [3:0] gray_wire = (bin_add >> 1) ^ bin_add;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            bin_out  <= 4'b0;
            bin_add  <= 4'b0;
            gray_out <= 4'b0;
        end else begin
            bin_out  <= {gray_wire[3],
                         ^gray_wire[3:2],
                         ^gray_wire[3:1],
                         ^gray_wire[3:0]};
            bin_add  <= bin_out + 4'd1;
            gray_out <= gray_wire;
        end
    end
endmodule
