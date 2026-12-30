module RefModule(input clk,input rst_n,input pass_request,output logic [7:0] clock,output logic red,output logic yellow,output logic green);
  localparam OFF=0,RED=1,GREEN=2,YELLOW=3;
  logic [1:0] phase;
  logic [6:0] timer;
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin
      phase<=OFF; timer<=0; clock<=10; red<=0; yellow<=0; green<=0;
    end else if(phase==OFF) begin
      if(timer==0) begin clock<=9; timer<=1; end
      else if(timer==1) begin clock<=8; timer<=2; end
      else begin phase<=RED; timer<=10; clock<=10; red<=1; yellow<=0; green<=0; end
    end else begin
      if(phase==GREEN && pass_request && timer>10) timer<=10;
      if(timer>1) begin clock<=timer-1; timer<=timer-1; end
      else begin
        case(phase)
          RED: begin phase<=GREEN; timer<=60; clock<=60; green<=1; red<=0; yellow<=0; end
          GREEN: begin phase<=YELLOW; timer<=5; clock<=5; yellow<=1; red<=0; green<=0; end
          default: begin phase<=RED; timer<=10; clock<=10; red<=1; yellow<=0; green<=0; end
        endcase
      end
    end
  end
endmodule
