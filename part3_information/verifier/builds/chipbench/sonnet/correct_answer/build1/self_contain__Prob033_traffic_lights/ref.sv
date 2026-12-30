// Reference model: traffic light controller with pedestrian request, active-low asynchronous reset.
// Visible behaviour (cycle accurate):
//   reset (async)        : clock=10, red=yellow=green=0
//   edge 1 after release : clock=9,  lights off
//   edge 2               : clock=8,  lights off
//   edge 3               : clock=10, red=1
//   RED   : clock 10..1 (10 cycles) -> next edge: clock=60, green=1 (red=0)
//   GREEN : clock 60..1 (60 cycles) -> next edge: clock=5,  yellow=1 (green=0)
//           pass_request sampled at an edge while green and clock>10: clock becomes 10 (else unaffected, count continues)
//   YELLOW: clock 5..1  (5 cycles)  -> next edge: clock=10, red=1 (yellow=0)
module RefModule (
    input        clk,
    input        rst_n,
    input        pass_request,
    output reg [7:0] clock,
    output reg       red,
    output reg       yellow,
    output reg       green
);
    localparam [2:0] S_OFF0 = 3'd0, S_OFF1 = 3'd1, S_OFF2 = 3'd2, S_RED = 3'd3, S_GREEN = 3'd4, S_YELLOW = 3'd5;
    reg [2:0] state;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state  <= S_OFF0;
            clock  <= 8'd10;
            red    <= 1'b0;
            yellow <= 1'b0;
            green  <= 1'b0;
        end else begin
            case (state)
                S_OFF0: begin clock <= 8'd9; state <= S_OFF1; end
                S_OFF1: begin clock <= 8'd8; state <= S_OFF2; end
                S_OFF2: begin clock <= 8'd10; red <= 1'b1; state <= S_RED; end
                S_RED: begin
                    if (clock == 8'd1) begin
                        clock <= 8'd60; red <= 1'b0; green <= 1'b1; state <= S_GREEN;
                    end else
                        clock <= clock - 8'd1;
                end
                S_GREEN: begin
                    if (clock == 8'd1) begin
                        clock <= 8'd5; green <= 1'b0; yellow <= 1'b1; state <= S_YELLOW;
                    end else if (pass_request && clock > 8'd10)
                        clock <= 8'd10;
                    else
                        clock <= clock - 8'd1;
                end
                S_YELLOW: begin
                    if (clock == 8'd1) begin
                        clock <= 8'd10; yellow <= 1'b0; red <= 1'b1; state <= S_RED;
                    end else
                        clock <= clock - 8'd1;
                end
                default: begin state <= S_OFF0; clock <= 8'd10; end
            endcase
        end
    end
endmodule
