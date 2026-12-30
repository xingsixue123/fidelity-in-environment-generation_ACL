module RefModule(input clk,input rst_n,input mode,output logic [3:0] number,output logic zero);
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin number<=0;zero<=0; end
    else begin
      number <= mode ? ((number==4'd9)?4'd0:number+4'd1) : ((number==0)?4'd9:number-4'd1);
      zero<=(number==0);
    end
  end
endmodule
