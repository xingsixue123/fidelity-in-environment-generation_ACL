module RefModule(
    input clk, rst_n, output logic data
);
    logic [5:0] reg_q;
    always_ff @(posedge clk or negedge rst_n) begin
        if(!rst_n) begin reg_q<=6'b001011; data<=0; end
        else begin data<=reg_q[5]; reg_q<={reg_q[4:0],reg_q[5]}; end
    end
endmodule
