module RefModule(input logic clk,rst_n,a,output logic match);
    logic [7:0] a_tem;
    always_ff @(posedge clk or negedge rst_n) begin
        if(!rst_n)begin a_tem<=0;match<=0;end
        else begin match<=(a_tem==8'b01110001);a_tem<={a_tem[6:0],a};end
    end
endmodule
