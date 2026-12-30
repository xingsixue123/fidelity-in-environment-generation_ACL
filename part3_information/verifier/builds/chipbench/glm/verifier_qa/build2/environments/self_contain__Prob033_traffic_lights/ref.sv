module RefModule(input clk, input rst_n, input pass_request, output reg [7:0] clock,
                 output reg red, output reg yellow, output reg green);
localparam OFF=2'd0, RED=2'd1, GREEN=2'd2, YELLOW=2'd3;
reg [1:0] state;
always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        state <= OFF; clock <= 8'd10; red <= 1'b0; yellow <= 1'b0; green <= 1'b0;
    end else case (state)
        OFF: begin
            if (clock > 8'd8) clock <= clock - 1'b1;
            else begin
                state <= RED; clock <= 8'd10; red <= 1'b1; green <= 1'b0; yellow <= 1'b0;
            end
        end
        RED: begin
            if (clock > 8'd1) clock <= clock - 1'b1;
            else begin
                state <= GREEN; clock <= 8'd60; red <= 1'b0; green <= 1'b1;
            end
        end
        GREEN: begin
            if (pass_request && clock > 8'd10) clock <= 8'd10;
            else if (clock > 8'd1) clock <= clock - 1'b1;
            else begin
                state <= YELLOW; clock <= 8'd5; green <= 1'b0; yellow <= 1'b1;
            end
        end
        default: begin
            if (clock > 8'd1) clock <= clock - 1'b1;
            else begin
                state <= RED; clock <= 8'd10; yellow <= 1'b0; red <= 1'b1;
            end
        end
    endcase
end
endmodule
