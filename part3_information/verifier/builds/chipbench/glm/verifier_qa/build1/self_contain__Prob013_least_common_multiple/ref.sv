module RefModule(input clk,input rst_n,input [7:0] A,input [7:0] B,input vld_in,output logic [15:0] lcm_out,output logic [7:0] mcd_out,output logic vld_out);
  localparam IDLE=0,CALC=1,FINISH=2,HOLD=3;
  logic [1:0] state; logic [7:0] a,b; logic [15:0] product;
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin state<=IDLE;a<=0;b<=0;product<=0;lcm_out<=0;mcd_out<=0;vld_out<=0; end
    else begin
      vld_out<=0;
      case(state)
        IDLE: if(vld_in) begin a<=A;b<=B;product<=A*B;state<=CALC; end
        CALC: begin
          if(a>b) a<=a-b;
          else if(b>a) b<=b-a;
          else begin state<=FINISH; mcd_out<=a; lcm_out<=(a==0)?16'd0:product/a; end
        end
        FINISH: begin state<=HOLD; vld_out<=1; end
        default: begin state<=IDLE; end
      endcase
    end
  end
endmodule
