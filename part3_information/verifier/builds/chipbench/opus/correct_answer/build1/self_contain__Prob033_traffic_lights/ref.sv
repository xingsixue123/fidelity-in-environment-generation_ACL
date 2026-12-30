`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: traffic lights.  Reset: lights off, clock=10; after release two edges with
// lights off (clock 9, 8), the third edge turns red on with clock=10.  Then red 10..1,
// green 60..1, yellow 5..1, red ...; at a green edge with pass_request=1 and clock>10 the
// countdown is set to 10.  rst_n asynchronous.
module RefModule (
    input            clk,
    input            rst_n,
    input            pass_request,
    output reg [7:0] clock,
    output reg       red,
    output reg       yellow,
    output reg       green
);
    reg [1:0] boot;     // edges since reset release before red (0,1,2 -> 3 = running)
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            boot <= 2'd0; clock <= 8'd10; red <= 1'b0; yellow <= 1'b0; green <= 1'b0;
        end else if (boot != 2'd3) begin
            boot <= boot + 2'd1;
            if (boot == 2'd2) begin clock <= 8'd10; red <= 1'b1; end
            else clock <= clock - 8'd1;
        end else if (red) begin
            if (clock == 8'd1) begin clock <= 8'd60; red <= 1'b0; green <= 1'b1; end
            else clock <= clock - 8'd1;
        end else if (green) begin
            if (clock == 8'd1) begin clock <= 8'd5; green <= 1'b0; yellow <= 1'b1; end
            else if (pass_request && clock > 8'd10) clock <= 8'd10;
            else clock <= clock - 8'd1;
        end else begin  // yellow
            if (clock == 8'd1) begin clock <= 8'd10; yellow <= 1'b0; red <= 1'b1; end
            else clock <= clock - 8'd1;
        end
    end
endmodule
