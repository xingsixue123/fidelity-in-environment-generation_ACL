module RefModule(input clk_fast,input clk_slow,input rst_n,input data_in,output logic data_out);
  logic flag,ff1,ff2;
  always @(posedge clk_fast or negedge rst_n) begin
    if(!rst_n) flag<=0; else if(data_in) flag<=~flag;
  end
  always @(posedge clk_slow or negedge rst_n) begin
    if(!rst_n) begin ff1<=0;ff2<=0;data_out<=0; end
    else begin ff1<=flag;ff2<=ff1;data_out<=(ff1!=ff2); end
  end
endmodule
