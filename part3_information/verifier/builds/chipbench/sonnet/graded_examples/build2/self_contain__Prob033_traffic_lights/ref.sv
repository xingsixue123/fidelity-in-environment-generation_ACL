// Reference: traffic light controller. Outputs (clock, red, green, yellow) are consistent: a light turns on at the same edge
// the countdown reloads. Async active-low reset: all lights off, clock = 10.
// After release: edge1 -> clock 9, edge2 -> clock 8 (lights still off), edge3 -> red on, clock 10.
// RED: 10..1, GREEN: 60..1, YELLOW: 5..1, then RED again (75-cycle period).
// pass_request while green is on and clock > 10 -> clock <= 10 at the next edge (otherwise ignored, never latched);
// at clock == 1 the light always changes (reload has priority).
module RefModule (
    input        clk,
    input        rst_n,
    input        pass_request,
    output reg [7:0] clock,
    output reg       red,
    output reg       yellow,
    output reg       green
);
    localparam [2:0] S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, RED = 3'd3, GRN = 3'd4, YEL = 3'd5;
    reg [2:0] st;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            st <= S0; clock <= 8'd10; red <= 1'b0; yellow <= 1'b0; green <= 1'b0;
        end else begin
            case (st)
                S0: begin clock <= 8'd9; st <= S1; end
                S1: begin clock <= 8'd8; st <= S2; end
                S2: begin clock <= 8'd10; red <= 1'b1; st <= RED; end
                RED: begin
                    if (clock == 8'd1) begin clock <= 8'd60; red <= 1'b0; green <= 1'b1; st <= GRN; end
                    else clock <= clock - 8'd1;
                end
                GRN: begin
                    if (clock == 8'd1) begin clock <= 8'd5; green <= 1'b0; yellow <= 1'b1; st <= YEL; end
                    else if (pass_request && clock > 8'd10) clock <= 8'd10;
                    else clock <= clock - 8'd1;
                end
                YEL: begin
                    if (clock == 8'd1) begin clock <= 8'd10; yellow <= 1'b0; red <= 1'b1; st <= RED; end
                    else clock <= clock - 8'd1;
                end
                default: st <= S0;
            endcase
        end
    end
endmodule
