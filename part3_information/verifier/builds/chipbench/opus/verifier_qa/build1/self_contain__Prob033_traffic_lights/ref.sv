// Reference: traffic lights. Countdown cnt (output clock) reloads 10/60/5 when the red/green/yellow
// output rises and decrements otherwise; a pedestrian request while green is on and cnt > 10 sets
// cnt to 10. The state changes when cnt == 3, the light-enable flags register one cycle later and
// the light outputs one cycle after that. Reset: lights off, clock = 10; red at the 3rd edge.
module RefModule (
    input            clk,
    input            rst_n,
    input            pass_request,
    output reg [7:0] clock,
    output reg       red,
    output reg       yellow,
    output reg       green
);
    localparam IDLE = 2'd0, S_RED = 2'd1, S_YELLOW = 2'd2, S_GREEN = 2'd3;
    reg [1:0] state;
    reg       p_red, p_yellow, p_green;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= IDLE;
            p_red <= 1'b0; p_yellow <= 1'b0; p_green <= 1'b0;
        end else begin
            case (state)
                IDLE: begin
                    p_red <= 1'b0; p_yellow <= 1'b0; p_green <= 1'b0;
                    state <= S_RED;
                end
                S_RED: begin
                    p_red <= 1'b1; p_yellow <= 1'b0; p_green <= 1'b0;
                    if (clock == 8'd3) state <= S_GREEN;
                end
                S_YELLOW: begin
                    p_red <= 1'b0; p_yellow <= 1'b1; p_green <= 1'b0;
                    if (clock == 8'd3) state <= S_RED;
                end
                default: begin   // S_GREEN
                    p_red <= 1'b0; p_yellow <= 1'b0; p_green <= 1'b1;
                    if (clock == 8'd3) state <= S_YELLOW;
                end
            endcase
        end
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)                                  clock <= 8'd10;
        else if (pass_request && green && clock > 8'd10) clock <= 8'd10;
        else if (!green && p_green)                  clock <= 8'd60;
        else if (!yellow && p_yellow)                clock <= 8'd5;
        else if (!red && p_red)                      clock <= 8'd10;
        else                                         clock <= clock - 8'd1;
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            red <= 1'b0; yellow <= 1'b0; green <= 1'b0;
        end else begin
            red <= p_red; yellow <= p_yellow; green <= p_green;
        end
    end
endmodule
