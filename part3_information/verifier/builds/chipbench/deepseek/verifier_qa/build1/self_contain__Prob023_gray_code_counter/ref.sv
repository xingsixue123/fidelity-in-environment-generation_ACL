module RefModule(
    input clk,
    input rst_n,
    output reg [3:0] gray_out
);
    reg [3:0] cnt;
    reg phase;
    function [3:0] b2g(input [3:0] b); begin b2g = (b >> 1) ^ b; end endfunction
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin cnt <= 0; phase <= 0; gray_out <= 0; end
        else if (phase) begin
            cnt <= cnt + 1'b1;
            gray_out <= b2g(cnt + 1'b1);
            phase <= 1'b0;
        end else phase <= 1'b1;
    end
endmodule
