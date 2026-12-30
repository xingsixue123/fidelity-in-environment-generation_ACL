module RefModule(input clk,input rst_n,input [9:0] money,input set,input boost,output logic [9:0] remain,output logic yellow,output logic red);
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) remain<=0;
    else if(set) remain<=remain+money;
    else if(boost) remain<=(remain>=2)?remain-10'd2:remain;
    else remain<=(remain>=1)?remain-10'd1:remain;
  end
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin yellow<=0;red<=0; end
    else begin yellow<=(remain>0 && remain<10); red<=(boost ? (remain<2):(remain<1)); end
  end
endmodule
