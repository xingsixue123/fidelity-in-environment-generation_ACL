module RefModule(
    input  wire       clk,
    input  wire       rst_n,
    input  wire       pass_request,
    output reg  [7:0] clock,
    output reg        red,
    output reg        yellow,
    output reg        green
);
    localparam [1:0] RED=2'd0, GREEN=2'd1, YELLOW=2'd2;
    reg [1:0] state;
    reg [7:0] cnt;
    reg [1:0] start_cnt;
    reg start_pending;
    reg [2:0] flag1, flag2;
    reg [7:0] next_dur;
    reg [2:0] next_flag;
    reg [1:0] next_state;

    function [7:0] duration(input [1:0] st);
        begin
            case (st)
                RED: duration = 8'd10;
                GREEN: duration = 8'd60;
                default: duration = 8'd5;
            endcase
        end
    endfunction

    function [2:0] onehot(input [1:0] st);
        begin
            case (st)
                RED: onehot = 3'b001;
                GREEN: onehot = 3'b100;
                default: onehot = 3'b010;
            endcase
        end
    endfunction

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= RED; cnt <= 8'd10; clock <= 8'd10; start_cnt <= 2'd0; start_pending <= 1'b1;
            flag1 <= 3'b001; flag2 <= 3'b001;
            red <= 1'b0; yellow <= 1'b0; green <= 1'b0;
        end else if (start_pending) begin
            if (start_cnt == 2'd0) begin
                clock <= 8'd9; start_cnt <= 2'd1; red <= 0; yellow <= 0; green <= 0;
            end else if (start_cnt == 2'd1) begin
                clock <= 8'd8; start_cnt <= 2'd2; red <= 0; yellow <= 0; green <= 0;
            end else begin
                clock <= 8'd10; cnt <= 8'd10; state <= RED;
                flag1 <= 3'b001; flag2 <= 3'b001;
                red <= 1'b1; yellow <= 1'b0; green <= 1'b0;
                start_pending <= 1'b0;
            end
        end else begin
            flag2 <= flag1;
            red <= flag2[0]; yellow <= flag2[1]; green <= flag2[2];

            if (state == GREEN && pass_request && cnt > 8'd10) begin
                cnt <= 8'd10;
                clock <= 8'd10;
            end else if (cnt == 8'd1) begin
                case (state)
                    RED: next_state = GREEN;
                    GREEN: next_state = YELLOW;
                    default: next_state = RED;
                endcase
                next_flag = onehot(next_state);
                next_dur = duration(next_state);
                if (next_state == GREEN && pass_request) next_dur = 8'd10;
                state <= next_state;
                flag1 <= next_flag;
                cnt <= next_dur;
                clock <= next_dur;
            end else begin
                cnt <= cnt - 8'd1;
                clock <= cnt - 8'd1;
                if (cnt == 8'd3) begin
                    case (state)
                        RED: next_state = GREEN;
                        GREEN: next_state = YELLOW;
                        default: next_state = RED;
                    endcase
                    flag1 <= onehot(next_state);
                end
            end
        end
    end
endmodule
