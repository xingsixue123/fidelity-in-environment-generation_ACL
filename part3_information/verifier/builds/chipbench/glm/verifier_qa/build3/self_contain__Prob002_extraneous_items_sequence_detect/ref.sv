module RefModule(input clk, rst_n, a, output logic match);
    logic [8:0] Ref_sr;
    logic front_done, front_ok;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            Ref_sr <= 0; front_done <= 0; front_ok <= 0; match <= 0;
        end else begin
            Ref_sr <= {Ref_sr[7:0],a};
            if (Ref_sr[2:0] == 3'b011) begin front_done <= 1; front_ok <= 1; end
            if (front_done) begin
                match <= front_ok && (Ref_sr[1:0] == 2'b11) && a;
                front_done <= 0; front_ok <= 0;
            end
        end
    end
endmodule
