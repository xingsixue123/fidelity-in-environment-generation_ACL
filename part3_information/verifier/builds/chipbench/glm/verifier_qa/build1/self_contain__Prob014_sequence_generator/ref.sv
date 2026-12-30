module RefModule(input clk,input rst_n,output logic data);
  logic [5:0] pattern;
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin pattern<=6'b001011; data<=1'b0; end
    else begin data<=pattern[5]; pattern<={pattern[4:0],pattern[5]}; end
  end
endmodule
