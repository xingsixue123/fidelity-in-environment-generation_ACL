module RefModule(input clk,input rst_n,input a,output logic match);
  logic [8:0] a_tem;
  logic front,back,front_q,back_q;
  assign front=(a_tem[8:6]==3'b011); assign back=(a_tem[2:0]==3'b110);
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin a_tem<=0; front_q<=0; back_q<=0; match<=0; end
    else begin a_tem<={a_tem[7:0],a}; front_q<=front; back_q<=back; match<=front_q&&back_q; end
  end
endmodule
