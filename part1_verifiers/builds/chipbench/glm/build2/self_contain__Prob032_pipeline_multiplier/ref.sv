module RefModule(
    input clk, rst_n, input [3:0] mul_a, mul_b, output logic [7:0] mul_out
);
    logic [7:0] stage;
    always_ff @(posedge clk or negedge rst_n) begin
        if(!rst_n) begin stage<=0; mul_out<=0; end
        else begin stage<=mul_a*mul_b; mul_out<=stage; end
    end
endmodule
