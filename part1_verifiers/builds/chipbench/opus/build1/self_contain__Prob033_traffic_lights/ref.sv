// Reference: traffic light controller. Countdown cnt (= clock output) reloads 10/60/5; the state
// transition is evaluated when cnt == 3, light-enable flags (p_*) register on the next edge and the
// light outputs one edge after that. Pedestrian request: when green is on and cnt > 10, cnt <= 10.
// Reset (asynchronous, active low): lights off, clock = 10; red comes on at the 3rd edge after
// release with clock = 10.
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
            state <= IDLE; p_red <= 1'b0; p_yellow <= 1'b0; p_green <= 1'b0;
        end else begin
            case (state)
                IDLE:     begin p_red <= 1'b0; p_green <= 1'b0; p_yellow <= 1'b0; state <= S_RED; end
                S_RED:    begin p_red <= 1'b1; p_green <= 1'b0; p_yellow <= 1'b0; if (clock == 8'd3) state <= S_GREEN;  end
                S_YELLOW: begin p_red <= 1'b0; p_green <= 1'b0; p_yellow <= 1'b1; if (clock == 8'd3) state <= S_RED;    end
                S_GREEN:  begin p_red <= 1'b0; p_green <= 1'b1; p_yellow <= 1'b0; if (clock == 8'd3) state <= S_YELLOW; end
            endcase
        end
    end
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)                                     clock <= 8'd10;
        else if (pass_request && green && clock > 8'd10) clock <= 8'd10;
        else if (!green && p_green)                     clock <= 8'd60;
        else if (!yellow && p_yellow)                   clock <= 8'd5;
        else if (!red && p_red)                         clock <= 8'd10;
        else                                            clock <= clock - 8'd1;
    end
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            red <= 1'b0; yellow <= 1'b0; green <= 1'b0;
        end else begin
            red <= p_red; yellow <= p_yellow; green <= p_green;
        end
    end
endmodule
