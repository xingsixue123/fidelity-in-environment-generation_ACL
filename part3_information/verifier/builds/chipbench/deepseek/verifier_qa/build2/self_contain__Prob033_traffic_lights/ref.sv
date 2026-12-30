module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       pass_request,
    output reg  [7:0] clock,
    output reg        red,
    output reg        yellow,
    output reg        green
);
    localparam [1:0] OFF = 2'd0, REDS = 2'd1, GREENS = 2'd2, YELLOWS = 2'd3;

    reg [1:0] state, next_state;
    reg [1:0] off_cnt;
    reg red_f, yellow_f, green_f;
    reg p_red, p_yellow, p_green;

    function [7:0] period;
        input [1:0] s;
        begin
            case (s)
                REDS:    period = 8'd10;
                GREENS:  period = 8'd60;
                YELLOWS: period = 8'd5;
                default: period = 8'd10;
            endcase
        end
    endfunction

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= OFF;
            next_state <= REDS;
            off_cnt <= 2'd0;
            clock <= 8'd10;
            red <= 1'b0;
            yellow <= 1'b0;
            green <= 1'b0;
            red_f <= 1'b0;
            yellow_f <= 1'b0;
            green_f <= 1'b0;
            p_red <= 1'b0;
            p_yellow <= 1'b0;
            p_green <= 1'b0;
        end else begin
            red <= red_f;
            yellow <= yellow_f;
            green <= green_f;
            case (state)
                OFF: begin
                    if (off_cnt == 2'd0) begin
                        clock <= 8'd9;
                        off_cnt <= 2'd1;
                    end else if (off_cnt == 2'd1) begin
                        clock <= 8'd8;
                        off_cnt <= 2'd2;
                        red_f <= 1'b1;
                    end else begin
                        clock <= 8'd10;
                        state <= REDS;
                        off_cnt <= 2'd0;
                    end
                end
                REDS: begin
                    if (clock == 8'd3) begin
                        p_red <= 1'b0; p_yellow <= 1'b0; p_green <= 1'b1;
                        next_state <= GREENS;
                        clock <= 8'd2;
                    end else if (clock == 8'd2) begin
                        red_f <= p_red; yellow_f <= p_yellow; green_f <= p_green;
                        clock <= 8'd1;
                    end else if (clock == 8'd1) begin
                        clock <= period(next_state);
                        state <= next_state;
                    end else begin
                        clock <= clock - 8'd1;
                    end
                end
                GREENS: begin
                    if (pass_request && (clock > 8'd10)) begin
                        clock <= 8'd10;
                    end else if (clock == 8'd3) begin
                        p_red <= 1'b0; p_yellow <= 1'b1; p_green <= 1'b0;
                        next_state <= YELLOWS;
                        clock <= 8'd2;
                    end else if (clock == 8'd2) begin
                        red_f <= p_red; yellow_f <= p_yellow; green_f <= p_green;
                        clock <= 8'd1;
                    end else if (clock == 8'd1) begin
                        clock <= period(next_state);
                        state <= next_state;
                    end else begin
                        clock <= clock - 8'd1;
                    end
                end
                YELLOWS: begin
                    if (clock == 8'd3) begin
                        p_red <= 1'b1; p_yellow <= 1'b0; p_green <= 1'b0;
                        next_state <= REDS;
                        clock <= 8'd2;
                    end else if (clock == 8'd2) begin
                        red_f <= p_red; yellow_f <= p_yellow; green_f <= p_green;
                        clock <= 8'd1;
                    end else if (clock == 8'd1) begin
                        clock <= period(next_state);
                        state <= next_state;
                    end else begin
                        clock <= clock - 8'd1;
                    end
                end
                default: begin
                    state <= OFF;
                    clock <= 8'd10;
                end
            endcase
        end
    end
endmodule
