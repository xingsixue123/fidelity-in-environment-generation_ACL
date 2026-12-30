module RefModule (
    input            clk,
    input            rst_n,
    input            pass_request,
    output reg [7:0] clock,
    output reg       red,
    output reg       yellow,
    output reg       green
);
    // state machine decides on cnt == 3; light-enable flags (p_*) register one cycle later,
    // the red/yellow/green outputs one more cycle after that. The countdown reloads when the
    // flags change (10 red, 60 green, 5 yellow), so the lights change together with the reload.
    localparam [1:0] IDLE = 2'd0, S_RED = 2'd1, S_YEL = 2'd2, S_GRN = 2'd3;
    reg [1:0] state;
    reg       p_red, p_yellow, p_green;
    reg [7:0] cnt;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= IDLE;
        end else begin
            case (state)
                IDLE:  state <= S_RED;
                S_RED: if (cnt == 8'd3) state <= S_GRN;
                S_GRN: if (cnt == 8'd3) state <= S_YEL;
                S_YEL: if (cnt == 8'd3) state <= S_RED;
                default: state <= IDLE;
            endcase
        end
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            p_red <= 1'b0; p_yellow <= 1'b0; p_green <= 1'b0;
        end else begin
            p_red    <= (state == S_RED);
            p_yellow <= (state == S_YEL);
            p_green  <= (state == S_GRN);
        end
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt <= 8'd10;
        end else if (pass_request && green) begin
            if (cnt > 8'd10) cnt <= 8'd10;
            else             cnt <= cnt - 8'd1;
        end else if (!green && p_green)   cnt <= 8'd60;
        else if (!yellow && p_yellow)     cnt <= 8'd5;
        else if (!red && p_red)           cnt <= 8'd10;
        else                              cnt <= cnt - 8'd1;
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            red <= 1'b0; yellow <= 1'b0; green <= 1'b0;
        end else begin
            red <= p_red; yellow <= p_yellow; green <= p_green;
        end
    end

    always @(*) clock = cnt;
endmodule
