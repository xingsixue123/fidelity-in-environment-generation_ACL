// Reference: traffic light controller with pedestrian request.
// Structure (matching the clarification of the prompt): a countdown counter cnt, a state machine that is evaluated at cnt==3,
// light-enable flags p_red/p_green/p_yellow registered one cycle after the state, and light outputs registered one cycle after the flags.
// clock shows the countdown counter.  Active-low asynchronous reset: all lights off, clock = 10.
//   after release: edge1 clock 9, edge2 clock 8 (lights off), edge3: red on, clock 10.
//   red: clock 10..1 (10 cycles), green: 60..1 (60 cycles), yellow: 5..1 (5 cycles), then red again.
// pass_request while green is on and the displayed clock > 10: the counter jumps to 10; otherwise no effect.
module RefModule (
    input        clk,
    input        rst_n,
    input        pass_request,
    output reg [7:0] clock,
    output reg       red,
    output reg       yellow,
    output reg       green
);
    localparam [1:0] ST_IDLE = 2'd0, ST_RED = 2'd1, ST_GREEN = 2'd2, ST_YELLOW = 2'd3;

    reg [1:0] state;
    reg       p_red, p_yellow, p_green;
    reg [7:0] cnt;

    // light-enable flags follow the state (evaluated with the counter value before the edge)
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state    <= ST_IDLE;
            p_red    <= 1'b0;
            p_yellow <= 1'b0;
            p_green  <= 1'b0;
        end else begin
            case (state)
                ST_IDLE: begin
                    p_red <= 1'b0; p_yellow <= 1'b0; p_green <= 1'b0;
                    state <= ST_RED;
                end
                ST_RED: begin
                    p_red <= 1'b1; p_yellow <= 1'b0; p_green <= 1'b0;
                    if (cnt == 8'd3) state <= ST_GREEN;
                end
                ST_GREEN: begin
                    p_red <= 1'b0; p_yellow <= 1'b0; p_green <= 1'b1;
                    if (cnt == 8'd3) state <= ST_YELLOW;
                end
                ST_YELLOW: begin
                    p_red <= 1'b0; p_yellow <= 1'b1; p_green <= 1'b0;
                    if (cnt == 8'd3) state <= ST_RED;
                end
                default: state <= ST_IDLE;
            endcase
        end
    end

    // countdown
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            cnt <= 8'd10;
        else if (pass_request && green && cnt > 8'd10)
            cnt <= 8'd10;
        else if (!green && p_green)
            cnt <= 8'd60;
        else if (!yellow && p_yellow)
            cnt <= 8'd5;
        else if (!red && p_red)
            cnt <= 8'd10;
        else
            cnt <= cnt - 8'd1;
    end

    always @(*) clock = cnt;

    // light outputs
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            red <= 1'b0; yellow <= 1'b0; green <= 1'b0;
        end else begin
            red <= p_red; yellow <= p_yellow; green <= p_green;
        end
    end
endmodule
