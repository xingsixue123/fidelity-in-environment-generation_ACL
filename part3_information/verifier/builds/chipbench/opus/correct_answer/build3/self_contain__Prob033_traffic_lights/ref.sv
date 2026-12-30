// Reference model: traffic lights. Reset (asynchronous, active low): lights off, clock = 10; the first two
// edges after release give clock 9, 8 with lights off; the third edge turns red on with clock = 10.
// Red 10..1, green 60..1, yellow 5..1 (one count per edge); at the edge where the count is 1 the next light
// turns on with its full count. During green, an edge with pass_request = 1 and clock > 10 sets clock = 10.
module RefModule (
    input            clk,
    input            rst_n,
    input            pass_request,
    output reg [7:0] clock,
    output reg       red,
    output reg       yellow,
    output reg       green
);
    localparam [2:0] I0 = 3'd0, I1 = 3'd1, I2 = 3'd2, R = 3'd3, G = 3'd4, Y = 3'd5;
    reg [2:0] st;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            st <= I0; clock <= 8'd10; red <= 1'b0; yellow <= 1'b0; green <= 1'b0;
        end else begin
            case (st)
                I0: begin clock <= clock - 8'd1; st <= I1; end
                I1: begin clock <= clock - 8'd1; st <= I2; end
                I2: begin clock <= 8'd10; red <= 1'b1; st <= R; end
                R:  if (clock == 8'd1) begin clock <= 8'd60; red <= 1'b0; green <= 1'b1; st <= G; end
                    else clock <= clock - 8'd1;
                G:  if (clock == 8'd1) begin clock <= 8'd5; green <= 1'b0; yellow <= 1'b1; st <= Y; end
                    else if (pass_request && clock > 8'd10) clock <= 8'd10;
                    else clock <= clock - 8'd1;
                Y:  if (clock == 8'd1) begin clock <= 8'd10; yellow <= 1'b0; red <= 1'b1; st <= R; end
                    else clock <= clock - 8'd1;
                default: st <= I0;
            endcase
        end
    end
endmodule
