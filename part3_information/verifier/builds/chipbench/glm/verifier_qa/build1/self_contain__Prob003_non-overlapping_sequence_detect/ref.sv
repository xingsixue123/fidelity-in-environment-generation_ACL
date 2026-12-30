module RefModule(input clk,input rst_n,input data,output logic match,output logic not_match);
  logic [2:0] idx; logic accepted;
  always @(*) begin
    match=(idx==5 && accepted); not_match=(idx==5 && !accepted);
    if(!rst_n) begin match=0; not_match=0; end
  end
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin idx<=0; accepted<=0; end
    else begin
      case(idx)
        0: begin accepted<=(data==0); idx<=1; end
        1: begin if(accepted && data!=1) accepted<=0; idx<=2; end
        2: begin if(accepted && data!=1) accepted<=0; idx<=3; end
        3: begin if(accepted && data!=1) accepted<=0; idx<=4; end
        4: begin if(accepted && data!=0) accepted<=0; idx<=5; end
        default: begin if(accepted && data!=0) accepted<=0; idx<=0; end
      endcase
    end
  end
endmodule
