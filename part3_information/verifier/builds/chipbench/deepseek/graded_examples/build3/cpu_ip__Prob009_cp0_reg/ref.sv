module RefModule(input clk, input rst, input we_i,
                 input [4:0] waddr_i, raddr_i, input [31:0] data_i,
                 input [31:0] excepttype_i, input [5:0] int_i,
                 input [31:0] current_inst_addr_i, input is_in_delayslot_i,
                 output reg [31:0] data_o, output reg [31:0] count_o, compare_o,
                 status_o, cause_o, epc_o, config_o, prid_o,
                 output reg timer_int_o);
  always @(posedge clk) begin
    if (rst) begin
      count_o <= 32'd0;
      compare_o <= 32'd0;
      status_o <= 32'h10000000;
      cause_o <= 32'd0;
      epc_o <= 32'd0;
      config_o <= 32'h00008000;
      prid_o <= 32'h004C0102;
      timer_int_o <= 1'b0;
    end else begin
      count_o <= count_o + 32'd1;
      cause_o[15:10] <= int_i;
      if (compare_o != 32'd0 && count_o == compare_o) timer_int_o <= 1'b1;

      if (we_i) begin
        case (waddr_i)
          5'd9:  count_o <= data_i;
          5'd11: begin compare_o <= data_i; timer_int_o <= 1'b0; end
          5'd12: status_o <= data_i;
          5'd13: begin
            cause_o[9:8] <= data_i[9:8];
            cause_o[23] <= data_i[23];
            cause_o[22] <= data_i[22];
          end
          5'd14: epc_o <= data_i;
          default: ;
        endcase
      end

      case (excepttype_i)
        32'h00000001: begin
          if (is_in_delayslot_i) begin
            epc_o <= current_inst_addr_i - 32'd4;
            cause_o[31] <= 1'b1;
          end else begin
            epc_o <= current_inst_addr_i;
            cause_o[31] <= 1'b0;
          end
          status_o[1] <= 1'b1;
          cause_o[6:2] <= 5'd0;
        end
        32'h00000008, 32'h0000000a, 32'h0000000c, 32'h0000000d: begin
          if (status_o[1] == 1'b0) begin
            if (is_in_delayslot_i) begin
              epc_o <= current_inst_addr_i - 32'd4;
              cause_o[31] <= 1'b1;
            end else begin
              epc_o <= current_inst_addr_i;
              cause_o[31] <= 1'b0;
            end
          end
          status_o[1] <= 1'b1;
          case (excepttype_i)
            32'h00000008: cause_o[6:2] <= 5'd8;
            32'h0000000a: cause_o[6:2] <= 5'd10;
            32'h0000000c: cause_o[6:2] <= 5'd12;
            default:      cause_o[6:2] <= 5'd13;
          endcase
        end
        32'h0000000e: status_o[1] <= 1'b0;
        default: ;
      endcase
    end
  end

  always @(*) begin
    if (rst) data_o = 32'd0;
    else begin
      case (raddr_i)
        5'd9:  data_o = count_o;
        5'd11: data_o = compare_o;
        5'd12: data_o = status_o;
        5'd13: data_o = cause_o;
        5'd14: data_o = epc_o;
        5'd15: data_o = prid_o;
        5'd16: data_o = config_o;
        default: data_o = 32'd0;
      endcase
    end
  end
endmodule
