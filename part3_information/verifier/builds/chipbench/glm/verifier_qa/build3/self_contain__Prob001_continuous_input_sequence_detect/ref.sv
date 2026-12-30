module RefModule(input clk, rst_n, a, output logic match);
    logic [7:0] Ref_a_tem;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin Ref_a_tem <= 0; match <= 0; end
        else begin
            Ref_a_tem <= {Ref_a_tem[6:0],a};
            match <= (Ref_a_tem == 8'b01110001);
        end
    end
endmodule
