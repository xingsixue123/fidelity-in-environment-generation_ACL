module RefModule(
    input  wire       clk,
    input  wire       rst_n,
    output reg  [3:0] gray_out
);
    reg [3:0] bin;
    reg toggle;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            bin <= 4'd0; toggle <= 1'b0; gray_out <= 4'd0;
        end else begin
            if (toggle) bin <= bin + 4'd1;
            toggle <= ~toggle;
            gray_out <= bin ^ (bin >> 1);
        end
    end
endmodule
