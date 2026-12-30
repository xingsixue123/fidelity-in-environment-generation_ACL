module RefModule(
    input  clk,
    input  rst_n,
    input  [1:0] wave_choice,
    output reg [4:0] wave
);
    reg [1:0] prev_choice;
    reg [3:0] sq_timer;
    reg [1:0] sq_phase; // 0 hold, 1 high, 2 low
    reg tri_dir;        // 1 up, 0 down

    task square_step;
        begin
            if (sq_phase == 2'd0) begin
                if (sq_timer == 4'd9) begin
                    sq_timer <= 4'd0;
                    sq_phase <= 2'd1;
                    wave <= 5'd20;
                end else sq_timer <= sq_timer + 4'd1;
            end else if (sq_phase == 2'd1) begin
                wave <= 5'd20;
                if (sq_timer == 4'd9) begin
                    sq_timer <= 4'd0;
                    sq_phase <= 2'd2;
                    wave <= 5'd0;
                end else sq_timer <= sq_timer + 4'd1;
            end else begin
                wave <= 5'd0;
                if (sq_timer == 4'd9) begin
                    sq_timer <= 4'd0;
                    sq_phase <= 2'd1;
                    wave <= 5'd20;
                end else sq_timer <= sq_timer + 4'd1;
            end
        end
    endtask

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wave <= 5'd0;
            prev_choice <= 2'd0;
            sq_timer <= 4'd0;
            sq_phase <= 2'd0;
            tri_dir <= 1'b1;
        end else begin
            prev_choice <= wave_choice;
            if (wave_choice == 2'd0) begin
                if (wave_choice != prev_choice) begin
                    // entering square: hold the present value for ten clocks
                    sq_timer <= 4'd0;
                    sq_phase <= 2'd0;
                end else begin
                    square_step;
                end
            end else if (wave_choice == 2'd1) begin
                wave <= (wave >= 5'd20) ? 5'd0 : (wave + 5'd1);
            end else begin
                if (wave_choice != prev_choice) begin
                    // entering triangle: take the first step away from the present value
                    if (wave == 5'd0) begin
                        tri_dir <= 1'b1;
                        wave <= 5'd1;
                    end else begin
                        tri_dir <= 1'b0;
                        wave <= wave - 5'd1;
                    end
                end else if (tri_dir) begin
                    if (wave >= 5'd20) begin
                        wave <= 5'd19;
                        tri_dir <= 1'b0;
                    end else wave <= wave + 5'd1;
                end else begin
                    if (wave == 5'd0) begin
                        wave <= 5'd1;
                        tri_dir <= 1'b1;
                    end else wave <= wave - 5'd1;
                end
            end
        end
    end
endmodule
