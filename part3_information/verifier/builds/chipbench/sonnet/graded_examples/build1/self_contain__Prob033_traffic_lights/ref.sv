`timescale 1ns/1ps
`default_nettype wire
// Traffic light controller with pedestrian request, active-low ASYNCHRONOUS reset.
//   reset (rst_n low): all lights off, clock = 10
//   after release: lights stay off for two edges (clock 9, 8), the third edge turns red on with clock = 10
//   red: clock 10..1 (10 cycles) -> green: 60..1 (60 cycles) -> yellow: 5..1 (5 cycles) -> red ...
//   the light outputs change on the same edge as the countdown reloads (clock shows the time left of the light that is on).
//   pass_request while green: if clock > 10 the countdown is cut to 10 (next value is 10), otherwise unchanged.
module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       pass_request,
    output reg  [7:0] clock,
    output reg        red,
    output reg        yellow,
    output reg        green
);
    localparam [2:0] S_OFF0 = 3'd0,   // first edge after reset release  (clock -> 9)
                     S_OFF1 = 3'd1,   // second edge                     (clock -> 8)
                     S_OFF2 = 3'd2,   // third edge: red on, clock -> 10
                     S_RED  = 3'd3,
                     S_GRN  = 3'd4,
                     S_YEL  = 3'd5;
    reg [2:0] st;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            st     <= S_OFF0;
            clock  <= 8'd10;
            red    <= 1'b0;
            yellow <= 1'b0;
            green  <= 1'b0;
        end else begin
            case (st)
                S_OFF0: begin clock <= clock - 8'd1; st <= S_OFF1; end
                S_OFF1: begin clock <= clock - 8'd1; st <= S_OFF2; end
                S_OFF2: begin clock <= 8'd10; red <= 1'b1; st <= S_RED; end
                S_RED: begin
                    if (clock == 8'd1) begin clock <= 8'd60; red <= 1'b0; green <= 1'b1; st <= S_GRN; end
                    else clock <= clock - 8'd1;
                end
                S_GRN: begin
                    if (clock == 8'd1) begin clock <= 8'd5; green <= 1'b0; yellow <= 1'b1; st <= S_YEL; end
                    else if (pass_request && clock > 8'd10) clock <= 8'd10;
                    else clock <= clock - 8'd1;
                end
                S_YEL: begin
                    if (clock == 8'd1) begin clock <= 8'd10; yellow <= 1'b0; red <= 1'b1; st <= S_RED; end
                    else clock <= clock - 8'd1;
                end
                default: st <= S_OFF0;
            endcase
        end
    end
endmodule
