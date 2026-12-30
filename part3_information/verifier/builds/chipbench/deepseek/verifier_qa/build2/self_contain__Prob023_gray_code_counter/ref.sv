module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    output reg  [3:0] gray_out
);
    reg [3:0] bin;
    reg phase;

    function [3:0] gray;
        input [3:0] b;
        begin
            gray = b ^ (b >> 1);
        end
    endfunction

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            bin <= 4'd0;
            gray_out <= 4'd0;
            phase <= 1'b0;
        end else if (!phase) begin
            phase <= 1'b1;
        end else begin
            phase <= 1'b0;
            bin <= bin + 4'd1;
            gray_out <= gray(bin + 4'd1);
        end
    end
endmodule
