module RefModule(
    input  clk,
    input  rst_n,
    input  pass_request,
    output reg [7:0] clock,
    output reg red,
    output reg yellow,
    output reg green
);
    localparam [1:0] S_RED=2'd0, S_GREEN=2'd1, S_YELLOW=2'd2;
    reg [1:0] state;
    reg [1:0] init;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state  <= S_RED;
            init   <= 2'd0;
            clock  <= 8'd10;
            red    <= 1'b0;
            yellow <= 1'b0;
            green  <= 1'b0;
        end else if (init < 2'd3) begin
            init <= init + 2'd1;
            if (init == 2'd0) clock <= 8'd9;
            else if (init == 2'd1) clock <= 8'd8;
            else begin
                clock <= 8'd10;
                red   <= 1'b1;
                yellow<= 1'b0;
                green <= 1'b0;
                state <= S_RED;
            end
        end else begin
            if (state == S_GREEN && pass_request && clock > 8'd10) begin
                clock <= 8'd10;
            end else if (clock <= 8'd1) begin
                case (state)
                    S_RED: begin
                        state <= S_GREEN; clock <= 8'd60;
                        red <= 1'b0; yellow <= 1'b0; green <= 1'b1;
                    end
                    S_GREEN: begin
                        state <= S_YELLOW; clock <= 8'd5;
                        red <= 1'b0; yellow <= 1'b1; green <= 1'b0;
                    end
                    default: begin
                        state <= S_RED; clock <= 8'd10;
                        red <= 1'b1; yellow <= 1'b0; green <= 1'b0;
                    end
                endcase
            end else begin
                clock <= clock - 8'd1;
            end
        end
    end
endmodule
