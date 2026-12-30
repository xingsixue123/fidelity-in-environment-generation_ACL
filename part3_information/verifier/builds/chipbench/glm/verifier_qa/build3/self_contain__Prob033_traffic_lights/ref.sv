module RefModule(input clk, rst_n, pass_request, output logic [7:0] clock,
    output logic red, yellow, green);
    typedef enum logic [1:0] {RED,GREEN,YELLOW} state_t;
    state_t state, next_state;
    logic [7:0] cnt;
    logic state_en, output_en;
    logic [1:0] startup;
    always_comb begin
        next_state = state;
        if (cnt == 1) case (state)
            RED: next_state = GREEN;
            GREEN: next_state = YELLOW;
            YELLOW: next_state = RED;
        endcase
    end
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt <= 10; state <= RED; state_en <= 0; output_en <= 0;
            red <= 0; yellow <= 0; green <= 0; startup <= 0;
        end else if (startup < 2) begin
            startup <= startup + 1;
            cnt <= (startup == 1) ? 10 : cnt - 1;
            state <= RED; state_en <= 0; output_en <= 0;
            red <= 0; yellow <= 0; green <= 0;
        end else begin
            if (state == GREEN && pass_request && cnt > 10) cnt <= 10;
            else if (cnt == 1) begin
                state <= next_state;
                case (next_state)
                    RED: cnt <= 10;
                    GREEN: cnt <= 60;
                    default: cnt <= 5;
                endcase
            end else cnt <= cnt - 1;
            state_en <= (state != RED) || (startup != 0);
            output_en <= state_en;
            red <= output_en && state == RED;
            yellow <= output_en && state == YELLOW;
            green <= output_en && state == GREEN;
        end
    end
    assign clock = cnt;
endmodule
