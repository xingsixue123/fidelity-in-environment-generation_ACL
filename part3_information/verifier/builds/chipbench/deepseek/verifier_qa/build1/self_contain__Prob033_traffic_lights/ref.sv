module RefModule(
    input clk,
    input rst_n,
    input pass_request,
    output reg [7:0] clock,
    output reg red,
    output reg yellow,
    output reg green
);
    localparam RED=2'd0, GREEN=2'd1, YELLOW=2'd2;
    reg [1:0] state, en_state;
    reg [7:0] cnt;
    reg [1:0] init;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt <= 8'd10; clock <= 8'd10;
            state <= RED; en_state <= RED;
            red <= 0; yellow <= 0; green <= 0;
            init <= 0;
        end else if (init < 2) begin
            init <= init + 1'b1;
            cnt <= 8'd9 - init;
            clock <= 8'd9 - init;
            red <= 0; yellow <= 0; green <= 0;
            state <= RED; en_state <= RED;
        end else if (init == 2) begin
            init <= 2'd3;
            cnt <= 8'd10; clock <= 8'd10;
            red <= 1; yellow <= 0; green <= 0;
            state <= RED; en_state <= RED;
        end else begin
            red    <= (en_state == RED);
            yellow <= (en_state == YELLOW);
            green  <= (en_state == GREEN);
            en_state <= state;
            if (cnt == 8'd3) begin
                case (state)
                    RED: state <= GREEN;
                    GREEN: state <= YELLOW;
                    YELLOW: state <= RED;
                    default: state <= RED;
                endcase
            end
            if (pass_request && state == GREEN && cnt > 8'd10) begin
                cnt <= 8'd10;
                clock <= 8'd10;
            end else if (cnt == 8'd1) begin
                case (state)
                    RED:    begin cnt <= 8'd10; clock <= 8'd10; end
                    GREEN:  begin cnt <= 8'd60; clock <= 8'd60; end
                    YELLOW: begin cnt <= 8'd5;  clock <= 8'd5;  end
                    default: begin cnt <= 8'd10; clock <= 8'd10; end
                endcase
            end else begin
                cnt <= cnt - 1'b1;
                clock <= cnt - 1'b1;
            end
        end
    end
endmodule
