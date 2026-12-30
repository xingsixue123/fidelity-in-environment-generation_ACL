module RefModule(
    input clk, rst_n, input [1:0] wave_choice, output logic [4:0] wave
);
    logic [4:0] timer;
    logic tri_up;
    logic [1:0] prev_choice;
    wire choice_changed = (wave_choice != prev_choice);
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin wave <= 0; timer <= 0; tri_up <= 1; prev_choice <= 0; end
        else begin
            prev_choice <= wave_choice;
            if (choice_changed) begin
                timer <= 0;
                if (wave_choice == 2'b10) tri_up <= (wave == 0);
            end else case (wave_choice)
                2'b00: if (timer == 9) begin timer <= 0; wave <= 20; end
                       else timer <= timer + 1;
                2'b01: wave <= (wave == 20) ? 0 : wave + 1;
                default:
                    if (tri_up) begin
                        wave <= (wave == 20) ? 19 : wave + 1;
                        if (wave == 20) tri_up <= 0;
                    end else begin
                        wave <= (wave == 0) ? 1 : wave - 1;
                        if (wave == 0) tri_up <= 1;
                    end
            endcase
        end
    end
endmodule
