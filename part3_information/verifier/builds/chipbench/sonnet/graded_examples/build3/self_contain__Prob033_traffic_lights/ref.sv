// Reference model: traffic light controller with pedestrian request.
// Start-up after reset release: 2 edges with lights off (clock 9, 8), 3rd edge: red on, clock 10.
// Then red (10..1) -> green (60..1, shortened to 10 on pass_request while clock > 10) -> yellow (5..1) -> red ...
// The lights change on the same edge on which the countdown reloads (clock shows 1 -> next phase).
module RefModule (
    input        clk,
    input        rst_n,
    input        pass_request,
    output reg [7:0] clock,
    output reg       red,
    output reg       yellow,
    output reg       green
);
    localparam [1:0] P_BOOT = 2'd0, P_RED = 2'd1, P_GRN = 2'd2, P_YEL = 2'd3;
    reg [1:0] phase;
    reg [1:0] bcnt;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            clock  <= 8'd10;
            red    <= 1'b0;
            yellow <= 1'b0;
            green  <= 1'b0;
            phase  <= P_BOOT;
            bcnt   <= 2'd0;
        end else begin
            case (phase)
                P_BOOT: begin
                    if (bcnt < 2'd2) begin
                        clock <= clock - 8'd1;
                        bcnt  <= bcnt + 2'd1;
                    end else begin
                        clock <= 8'd10;
                        red   <= 1'b1;
                        phase <= P_RED;
                    end
                end
                P_RED: begin
                    if (clock == 8'd1) begin
                        clock <= 8'd60; red <= 1'b0; green <= 1'b1; phase <= P_GRN;
                    end else begin
                        clock <= clock - 8'd1;
                    end
                end
                P_GRN: begin
                    if (clock == 8'd1) begin
                        clock <= 8'd5; green <= 1'b0; yellow <= 1'b1; phase <= P_YEL;
                    end else if (pass_request && clock > 8'd10) begin
                        clock <= 8'd10;
                    end else begin
                        clock <= clock - 8'd1;
                    end
                end
                P_YEL: begin
                    if (clock == 8'd1) begin
                        clock <= 8'd10; yellow <= 1'b0; red <= 1'b1; phase <= P_RED;
                    end else begin
                        clock <= clock - 8'd1;
                    end
                end
            endcase
        end
    end
endmodule
