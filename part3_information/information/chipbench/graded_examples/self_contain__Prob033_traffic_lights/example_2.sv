module TopModule (
    input  wire       clk,
    input  wire       rst_n,        // active-low asynchronous reset
    input  wire       pass_request,
    output reg  [7:0] clock,
    output reg        red,
    output reg        yellow,
    output reg        green
);
    localparam [1:0] RED = 2'd0, GRN = 2'd1, YEL = 2'd2, BOOT = 2'd3;

    reg [1:0] st;      // light state being driven
    reg [1:0] d1;      // first pipeline stage of the light state
    reg [1:0] boot;    // start-up sequence: 0,1,2 then 3 = done

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            st     <= BOOT;
            d1     <= BOOT;
            boot   <= 2'd0;
            clock  <= 8'd10;
            red    <= 1'b0;
            yellow <= 1'b0;
            green  <= 1'b0;
        end else begin
            // light outputs are two registers behind the state
            d1     <= st;
            red    <= (d1 == RED);
            green  <= (d1 == GRN);
            yellow <= (d1 == YEL);

            if (boot != 2'd3) begin
                // start-up: lights off, clock shows 9 then 8, then red with clock 10
                boot <= boot + 2'd1;
                case (boot)
                    2'd0: begin st <= RED; clock <= 8'd9;  end
                    2'd1: begin            clock <= 8'd8;  end
                    default: begin         clock <= 8'd10; end
                endcase
            end else if (clock == 8'd1) begin
                // phase ends: move to the next light and reload the countdown
                case (st)
                    RED: begin st <= GRN; clock <= 8'd60; end
                    GRN: begin st <= YEL; clock <= 8'd5;  end
                    default: begin st <= RED; clock <= 8'd10; end
                endcase
            end else begin
                // pedestrian request shortens remaining green time to 10
                if (st == GRN && pass_request && clock > 8'd10)
                    clock <= 8'd10;
                else
                    clock <= clock - 8'd1;
            end
        end
    end
endmodule
