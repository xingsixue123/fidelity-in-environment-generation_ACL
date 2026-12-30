module RefModule(
    input  logic clk,
    input  logic rst_n,
    input  logic pass_request,
    output logic [7:0] clock,
    output logic red,
    output logic yellow,
    output logic green
);
    localparam int OFF=0, RED=1, GREEN=2, YELLOW=3;
    int state;
    logic [7:0] cnt;
    logic light_en;
    logic [7:0] light_clock;
    logic red_en, yellow_en, green_en;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin state <= OFF; cnt <= 10; red_en <= 0; yellow_en <= 0; green_en <= 0; light_en <= 0; light_clock <= 0; end
        else begin
            if (cnt == 0) begin
                case (state)
                    OFF: begin state <= RED; cnt <= 10; end
                    RED: begin state <= GREEN; cnt <= 60; end
                    GREEN: begin state <= YELLOW; cnt <= 5; end
                    YELLOW: begin state <= RED; cnt <= 10; end
                endcase
            end else if (state == GREEN && pass_request && cnt > 10) cnt <= 10;
            else cnt <= cnt - 1;
            red_en <= (state == RED);
            yellow_en <= (state == YELLOW);
            green_en <= (state == GREEN);
            light_en <= light_en ? 0 : (state != OFF);
            light_clock <= cnt;
            if (light_en) begin
                red <= red_en;
                yellow <= yellow_en;
                green <= green_en;
                clock <= light_clock;
            end
        end
    end
endmodule
