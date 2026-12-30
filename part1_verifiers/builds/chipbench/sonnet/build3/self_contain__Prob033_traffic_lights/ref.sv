// Reference: traffic light controller with double-registered light outputs (see prompt clarification).
//   state machine moves when the countdown cnt == 3, state flags p_* register one cycle later, the light
//   outputs one cycle after that; the counter reloads (10 red / 60 green / 5 yellow) at the edge where a light
//   output is about to change (p_x set while x still 0). clock == cnt.
//   After reset: lights off, clock=10; edge1 -> clock 9, edge2 -> clock 8, edge3 -> red on, clock 10.
//   pass_request while green is on and cnt > 10 reloads the counter with 10.
module RefModule (
    input            clk,
    input            rst_n,
    input            pass_request,
    output reg [7:0] clock,
    output reg       red,
    output reg       yellow,
    output reg       green
);
    localparam [1:0] S_IDLE = 2'd0, S_RED = 2'd1, S_GREEN = 2'd2, S_YEL = 2'd3;

    reg [1:0] state;
    reg [7:0] cnt;
    reg       p_red, p_yellow, p_green;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state    <= S_IDLE;
            cnt      <= 8'd10;
            p_red    <= 1'b0;
            p_yellow <= 1'b0;
            p_green  <= 1'b0;
            red      <= 1'b0;
            yellow   <= 1'b0;
            green    <= 1'b0;
        end else begin
            case (state)
                S_IDLE:  state <= S_RED;
                S_RED:   if (cnt == 8'd3) state <= S_GREEN;
                S_GREEN: if (cnt == 8'd3) state <= S_YEL;
                S_YEL:   if (cnt == 8'd3) state <= S_RED;
                default: state <= S_IDLE;
            endcase
            p_red    <= (state == S_RED);
            p_green  <= (state == S_GREEN);
            p_yellow <= (state == S_YEL);
            red      <= p_red;
            green    <= p_green;
            yellow   <= p_yellow;

            if      (p_green  && !green)  cnt <= 8'd60;
            else if (p_yellow && !yellow) cnt <= 8'd5;
            else if (p_red    && !red)    cnt <= 8'd10;
            else if (pass_request && green && cnt > 8'd10) cnt <= 8'd10;
            else                          cnt <= cnt - 8'd1;
        end
    end

    always @(*) clock = cnt;
endmodule
