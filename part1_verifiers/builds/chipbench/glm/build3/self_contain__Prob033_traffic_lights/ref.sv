module RefModule (
    input wire clk,
    input logic rst_n,
    input logic pass_request,
    output logic [7:0] clock,
    output logic red,
    output logic yellow,
    output logic green
);
    logic [7:0] cnt;
    logic [1:0] state;
    logic [1:0] off_count;
    localparam OFF=0, RED=1, GREEN=2, YELLOW=3;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt <= 10;
            state <= OFF;
            off_count <= 0;
            red <= 0;
            yellow <= 0;
            green <= 0;
            clock <= 10;
        end else begin
            case (state)
                OFF: begin
                    off_count <= off_count + 1;
                    if (off_count == 1) state <= RED;
                end
                RED: begin
                    if (cnt == 1) begin
                        cnt <= 60;
                        state <= GREEN;
                    end else cnt <= cnt - 1;
                end
                GREEN: begin
                    if (cnt == 1) begin
                        cnt <= 5;
                        state <= YELLOW;
                    end else begin
                        if (pass_request && cnt > 10) cnt <= 10;
                        else cnt <= cnt - 1;
                    end
                end
                YELLOW: begin
                    if (cnt == 1) begin
                        cnt <= 10;
                        state <= RED;
                    end else cnt <= cnt - 1;
                end
            endcase
            clock <= cnt;
            red <= (state == RED);
            yellow <= (state == YELLOW);
            green <= (state == GREEN);
        end
    end
endmodule

