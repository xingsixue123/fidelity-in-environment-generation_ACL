`timescale 1ns/1ps

module RefModule(
    input clk,
    input rst_n,
    input pass_request,
    output reg [7:0] clock,
    output reg red,
    output reg yellow,
    output reg green
);
    localparam RED = 2'd0;
    localparam GREEN = 2'd1;
    localparam YELLOW = 2'd2;
    localparam NONE = 2'd3;

    reg [1:0] state;
    reg [1:0] en1, en2;
    reg started;
    reg [1:0] start_phase;
    reg reload_pending;
    reg reload_stage;
    reg [1:0] reload_state;

    function [1:0] next_state(input [1:0] s);
        begin
            case (s)
                RED: next_state = GREEN;
                GREEN: next_state = YELLOW;
                YELLOW: next_state = RED;
                default: next_state = RED;
            endcase
        end
    endfunction

    function [7:0] reload_value(input [1:0] s);
        begin
            case (s)
                RED: reload_value = 8'd10;
                GREEN: reload_value = 8'd60;
                YELLOW: reload_value = 8'd5;
                default: reload_value = 8'd10;
            endcase
        end
    endfunction

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            clock <= 8'd10;
            red <= 1'b0;
            yellow <= 1'b0;
            green <= 1'b0;
            state <= RED;
            en1 <= NONE;
            en2 <= NONE;
            started <= 1'b0;
            start_phase <= 2'd0;
            reload_pending <= 1'b0;
            reload_stage <= 1'b0;
            reload_state <= RED;
        end else begin
            red <= (en2 == RED);
            yellow <= (en2 == YELLOW);
            green <= (en2 == GREEN);
            en2 <= en1;

            if (!started) begin
                case (start_phase)
                    2'd0: begin
                        en1 <= RED;
                        clock <= 8'd9;
                        start_phase <= 2'd1;
                    end
                    2'd1: begin
                        clock <= 8'd8;
                        start_phase <= 2'd2;
                    end
                    default: begin
                        clock <= 8'd10;
                        state <= RED;
                        started <= 1'b1;
                        start_phase <= 2'd0;
                    end
                endcase
            end else if (reload_pending) begin
                if (!reload_stage) begin
                    if (clock > 8'd0) clock <= clock - 8'd1;
                    reload_stage <= 1'b1;
                end else begin
                    clock <= reload_value(reload_state);
                    state <= reload_state;
                    reload_pending <= 1'b0;
                    reload_stage <= 1'b0;
                end
            end else begin
                if ((state == GREEN) && pass_request && (clock > 8'd10))
                    clock <= 8'd10;
                else if (clock > 8'd0)
                    clock <= clock - 8'd1;

                if (clock == 8'd3) begin
                    en1 <= next_state(state);
                    reload_state <= next_state(state);
                    reload_pending <= 1'b1;
                    reload_stage <= 1'b0;
                end
            end
        end
    end
endmodule
